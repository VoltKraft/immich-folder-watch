# Linux x64 recipient rehearsal at 9694c2ee

Use `9694c2eead9b60617d5c173dcde8e5d5a954a7ba` for this private
control. It contains the [two recovery fixes](recovery-9694c2ee.md).
An operator supplied the six project files and pinned build tools.
The guest had no other checkout, credentials or producer Cargo cache.
No external recipient, private Actions download, Ubuntu runner, installed
GNOME session or ARM64 build participated. An operator must still
[verify source access and terms](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).

## Recover the regular inputs

Use a disposable Debian 13 x64 guest with Git 2.56.1, Python 3.13,
Bash, curl, coreutils, tar, build-essential, binutils, pkg-config, ca-certificates and
the Flatpak tools in the [Linux job](../../.github/workflows/rust-candidate-linux.yaml).
Use an executable, private temporary filesystem. Prepare the authenticated
Rust 1.100.0 Linux x64 host tools separately with
`bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu`
in a clean tree of this revision. Expose only its `artifacts/rust/toolchain`
directory read-only as `/host` in the guest. Keep the two reviewed
observer scripts `candidate_linux.py` and `candidate_relink.py` from
[offline](../../tools/rust-qa/prototype/offline) and the matching observer
`candidate_receipt.py` in a separate read-only directory `OBSERVER`.
Record their commit and SHA-256 separately. The trial used the scripts at `af6eac54`.

Use the [initial download procedure](windows-project-recovery.md#check-the-initial-download)
with the control revision. Require `project.pack` SHA-256
`5046bc0ffd1cd00fa96953e5f7f34e734029a2ff75b7af737bb0a92015b95bfd`
and `SHA256SUMS` SHA-256
`875619a57036fd28e45e04b6754151bf0f141eb139fc14709e532481a70c9ca6`.
Use the [packaged restoration](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
through `fetch`. Expect 485 HTTPS inputs and one project patch.
Disconnect all external networking and keep only private loopback.
Stay in `$work/project` in the same shell. The separate `verify`
trial in the packaged instructions changes 14 archives. The regular
Linux workflow changes eleven. Keep the acquisition cache untouched.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
o=$(mktemp -d)
git -C "$o" init --template= -q
printf '%s\n' "$REVISION" > "$o/.git/shallow"
git -C "$o" index-pack --stdin < "$PROJECT/project.pack"
git -C "$o" checkout -q --detach "$REVISION"
cp "$OBSERVER"/{candidate_linux,candidate_receipt}.py "$o/$qa/"
python3.13 -IB "$o/$qa/candidate_linux.py" "$REVISION" "$PROJECT" \
    "$work/downloads" "$work/originals.tar"
echo "c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b  $work/originals.tar" |
    sha256sum --strict -c -
test ! -e artifacts
tar -xf "$work/originals.tar"
ln -s /host artifacts/rust/toolchain
mkdir -p tools/rust-qa/gui/artifacts
```

The second checkout keeps observer changes outside the product.
Use a fresh destination on a filesystem supporting hard links.
Check a private candidate against its own trusted workflow and
[original listings and ZIPs](candidate-project-receipts.md#verify-a-new-private-candidate).
The trial generated 111,226,880 bytes twice. All 486 regular members
matched the input files used to build the product. This includes the
regular versions of base64, libloading and wit-bindgen. Keep the kit
private and [review embedded files](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives)
before any transfer.

## Build and check the actual archives

In a fresh offline environment with a private temporary home, use the
restored project as the current directory. The trial mounted it at
`/work` and the fresh results directory at `/results`. Keep an empty
executable temporary volume for build tools and the staging directory.

```bash
export PATH="$PWD/artifacts/rust/toolchain/bin:/usr/bin:/bin"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home" CARGO_NET_OFFLINE=true LC_ALL=C.UTF-8
rev=$(git rev-parse HEAD)
test "$rev" = "$REVISION"
test "$(git rev-list --count HEAD)" = 1
q=tools/rust-qa
review=artifacts/rust/combined-profile/runs/candidate
python3 -B "$q/workspace_sources.py" x86_64-unknown-linux-gnu > /results/worker-inputs.json
python3 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
python3 -B "$q/native-notice-input.py" cache
python3 -B "$q/combined-profile/run.py" --output "$review"
sha256sum "$review/inventory.json"
python3 -B "$q/prototype/build_linux.py" "$rev" --arch x86_64 --jobs 3 \
    --consumer --replay-stage "ifw-prototype-build-${rev:0:8}" \
    --notices "$review/inventory.json" --output /results/portable
archive=/results/portable/immich-folder-watch-linux-x64.tar.gz
read -r digest _ < <(sha256sum "$archive")
python3 -B "$q/prototype/flatpak/build.py" --revision "$rev" --arch x86_64 \
    --archive "$archive" --sha256 "$digest" --notices "$review/inventory.json" \
    --output /results/flatpak
mkdir /results/unpacked
tar -xzf "$archive" -C /results/unpacked
package=/results/unpacked/immich-folder-watch-linux-x64
(cd "$package" && sha256sum --strict -c SHA256SUMS)
```

Expect 472 authenticated registry archives, no additional downloads and
inventory SHA-256 `f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2`.
Keep the existing egui and hyper-util warnings with the log.

The Debian trial verified the [workflow notice comparisons](../../.github/workflows/rust-candidate-linux.yaml)
for pxfm, vello_common and the native credits including the IETF
reference. The Windows division notice was absent. All 1,937 notice
hashes in the portable ZIP matched across 343 package records.
The Flatpak reimport reproduced the exported commit
`028874259d198e7805b4b4bfb2998f75c3f31243d5326b0f745c71b939e785e6`.
Compare the original and relinked executables separately. Different
host versions can change the following local control hashes.

| Original output | SHA-256 |
| --- | --- |
| Portable TAR | `daf633c0d82eddb076e3b4cf8fabecc30d3c09a9f9c4e4b537e35f11664bd41c` |
| Flatpak | `e3e08fd4472e4c7ab68866db00d2c800af21651d2593c93f6525d770a2d6c263` |
| Editor | `1bd2203f5a98be614908be050a8fe81d140599c17a285264c45a8402bb2aee3d` |
| Worker | `82c30db2e1fbe158e107f686f1d9171fbb01ce94618193bd05dde6f76c88d5a8` |
| Notebook | `e76939c5d56bb9540c370ff88c3244b84e5d44db7a6491905590b8077c25f342` |

Check the Linux subset of the [font reader](../../tools/rust-qa/prototype/offline/package-fonts.md)
directly on the local TAR. Run from the restored tree with the generated
GUI inputs. The paired reader requires the later authenticated MSI and
Flatpak set and remains **unperformed**.

```bash
python3 -IB - "$archive" "$REVISION" <<'PY'
from pathlib import Path
import sys, json
sys.path.insert(0, 'tools/rust-qa/prototype/offline')
import package_fonts as pf
archive, rev = sys.argv[1:]
inputs = pf.originals(rev)
result = pf.inspect(pf.LINUX, pf.flatpak.unpack_portable(Path(archive).read_bytes()), rev, inputs)
print(json.dumps(result, indent=2))
PY
```

All five originals matched readable, non-writable editor segments and
the corresponding OFL and SPDX records. Notice ZIP SHA-256 was
`f30c40d015b13f83a8bdcbb052763929249a9156c287b089c8da94cd3584cb36`.
The recovered source TAR passed the Linux job's projected input check.

## Relink the two GUI programs

Use the disposable build cache from the command above. Remain in the
offline guest with only loopback and no unrelated Cargo configuration.
Keep original receipts and programs outside the target directory.
The [observer](../../tools/rust-qa/prototype/offline/candidate_relink.py)
uses the restored commit's own build helpers and changes Cargo target
outputs. Use a separate tree for subsequent builds.

```bash
python3.13 -IB "$OBSERVER/candidate_relink.py" "$REVISION" /results/portable \
    --jobs 2 > /results/relink.json
```

Both builds used a local copy of `wayland-protocols-plasma 0.3.12`.
The shipped LGPL protocol matched the original XML. Adding the synthetic
`ifw_local_relink` request changed only the desired dependency's source
and checksum fields in each lock. The new marker was present in both
stripped ELF files. The original crate, worker and all six original
outputs retained their digests. The Notebook matched 234 dependency
packages and 1,235 notices in the portable profile.

| Modified link | Matching compiler units | SHA-256 |
| --- | ---: | --- |
| Editor | 290 | `f5bfa0e42026ee7cd71e30d9f8c9d09c6125021b903b784f9e1a5dfffd4aca4a` |
| Notebook | 286 | `8a8632ecf6a0fa84eb2c0ee18f5bd92d094f37f574b73f267c611932bbab5f6b` |

Keep the full [relink materials and permissions](linux-recipient-e2845a6c.md)
alongside any authorized copy. Verify the actual recipient can edit,
recompile, install and debug a modified program on their own system.
These test edits were never launched. **Independent rebuild and
installation remain unperformed.**

## Check the packaged worker

Use [both pipe and stop trials](../../tools/rust-qa/prototype/editor-disconnect.md)
with the extracted worker and sibling `REVISION.txt`. Require a populated
system CA store even for the local HTTP peer. An initial minimal guest
without the CA bundle failed during HTTP setup before inventory. The
first attempt to mount the bundle under a read-only parent also failed.
With the Debian CA certificates available at
`/etc/ssl/certs/ca-certificates.crt` the same worker passed all four
disconnect and four blocked-report cases. No outside network was used.

```bash
worker="$package/immich-folder-watch-worker"
for trial in editor_disconnect editor_stop_boundary upload_new_stop upload_new_final_inventory settings_races
do
    python3 -B "tools/rust-qa/prototype/$trial.py" "$worker" > "/results/$trial.json"
done
```

Require successful exits, stable mappings across restarts, exactly
one late transfer, no duplicate and preserved source files. Keep each
output and the original failures. Repeat against the actual replacement
packages in the [native acceptance checks](candidate-checks.md).
