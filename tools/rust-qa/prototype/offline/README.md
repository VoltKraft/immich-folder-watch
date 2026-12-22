# Rebuilding the portable Linux x64 package offline

Extract the source kit into an empty directory on a Linux x64 system.
Verify the kit's SHA-256 against the accompanying build record before
running its scripts. The host needs Python 3.11 or later, Git, GNU tar
with xz support, GNU binutils, patch, a POSIX shell and Bubblewrap with
unprivileged nested user namespaces. Run as a normal user.

```sh
python3 -B rebuild.py --output /path/to/new-build-directory --jobs 2
```

The build runs with a private network namespace, an empty home directory
and a fresh Cargo target directory. The supplied original Rust toolchain,
Ubuntu base and compiler packages are installed in the temporary build
environment. The build directory keeps the project sources, generated Cargo
sources and resulting binaries. The Linux archive is under `linux-x64/`.
Compare `result.json` with the original archive's SHA-256. It also checks
each archive member, including notices and the compiler receipt.

If `kit.json` includes a `flatpak` entry, the same command also rebuilds
the GNOME x64 bundle and imports it into a fresh private OSTree repository.
This needs the host's Flatpak CLI, OSTree CLI, desktop-file-validate and
the system Python's GLib bindings (PyGObject). Running the application
also needs its Flatpak runtime. The verified bundle and build record are
under `flatpak-linux-x64/`. Compare `flatpakSha256` in `result.json` with
the original bundle's digest. The installed commit, compiler receipt and
license file digests are recorded in `flatpak-linux-x64/build.json`.

The kit includes the ordinary Rust sources and the reviewed crate, font and
text inputs. The build restores the specified Git commit with its trees and
blobs. Ubuntu 24.04 supplies the linker and C compiler used for the Rust build.
The host supplies GNU strip and the Python/zlib implementation used for the final
archive. The full SHA-256 comparison verifies their output on the receiving host.
The kit reproduces the standard Linux package with the guide and notice format
selected by its binary revision. Before writing a kit, the producer checks
the entire portable archive against a fresh run of that revision's packager.
It copies the staged originals into a temporary checkout. For revisions
with a portable SPDX inventory, the checkout reconstructs its own hyper-util,
GUI text, font and registry inputs. This keeps later connector patches
out of historical inventories. Earlier packagers use their original notices ZIP.
Windows x64 builds require native Windows compiler and SDK inputs.

## Create the Ubuntu x64 kit for the AT-SPI backport

Run in the project checkout with the verified Ubuntu portable archive,
the original compiler and crate caches and the regenerated combined profile.
Set `revision` to the full binary commit, `portable` to the archive path,
`digest` to its recorded SHA-256, `inventory` to this revision's regenerated
`inventory.json` and `output` to a new TAR path.

```sh
python3 -IB tools/rust-qa/prototype/offline/kit.py --revision "$revision" \
  --linux-package "$portable" --sha256 "$digest" \
  --notices "$inventory" \
  --output "$output"
```

For a paired bundle append `--flatpak "$bundle" "$bundle_sha256"`.
The input inventory must have its reviewed x86_64 target JSON alongside
it. The kit retains the authenticated inventory and target features for
both offline packaging steps. Expect 472 registry archives across the four
locks. From `8a82ffcb` expect 458 originals and [14 modified archives](../../../../docs/rust/regular-fixtures.md).
The previous generation at `2d29029e` used 460 originals and twelve changes.
The [source review](../../kit-sources.json) covers the [first eleven](../../../../docs/rust/cargo-regular-2.md).
Compare the additional `base64-0.23.1.crate` digest to the [YAML review
and archive check](../../../../docs/rust/regular-base64.md).
The four Cargo locks still identify upstream releases. Compare the eleven
`inputs.projectedArchives` digests in `kit.json` to `archives` in the
review, adding `.crate` to the review keys. The assembler and the offline
rebuild must reject mixed sources or renamed originals. Earlier kits use
eleven, nine, three or no modified archives. Expect the 57-file AT-SPI compiler tree from the
original AT-SPI crate. The test-only validator archives and their XML
dependency must be absent. For historical Ubuntu kits before the AT-SPI
backport omit `--notices` and retain the original qualified notice ZIPs
and inventory.

## Relink the desktop with changed library sources

After a verified rebuild, run the supplied example or pass the directory of
a modified dependency with the same Cargo package name and version. Use a
fresh output path outside the kit, build and replacement directories. The
original build directory is mounted read-only.

```sh
python3 -B relink.py --build-dir /path/to/new-build-directory --output /path/to/relink --example
python3 -B relink.py --build-dir /path/to/new-build-directory --output /path/to/custom --replacement /path/to/edited-crate
```

The example adds an unused request to the LGPL Wayland blur protocol. The
test searches for its name in the newly linked editor and checks its absence
from the original. The relinked directory contains the desktop, the original
worker and a receipt identifying the replacement source tree, compiler units and
executable hashes. The tree digest covers relative paths, directories, file bytes
and executable bits in the copy supplied to the compiler. Cargo reuses the first
build’s target directory through a private copy. The receipt identifies Cargo
packages and build roles. Individual intermediate object hashes are outside its scope.

To browse the tracked project source without installing a compiler, run
these commands from the extracted kit. The revision is also in `kit.json`.

```sh
revision=$(python3 -c 'import json; print(json.load(open("kit.json"))["revision"])')
git init ../ifw-source
printf '%s\n' "$revision" > ../ifw-source/.git/shallow
git -C ../ifw-source index-pack --stdin < project.pack
git -C ../ifw-source checkout --detach "$revision"
```
