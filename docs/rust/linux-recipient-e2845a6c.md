# Linux x64 recipient trial at e2845a6c

For a reconstruction without the QA ZIP or a previous Actions run,
use the [public input trial](linux-public-e2845a6c.md). It keeps the
same Ubuntu output checks and records the new host package versions.

## Inputs and comparison

[The isolated job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50671717954)
at observer `424a31d4` starts with an empty workspace. The only project
download is the [original Linux x64 input archive](candidate-e2845a6c.sha256)
from run 50667456778. The job restores one Git commit, ignores the saved
dependency review and regenerates the sources, graph and notices. Rust
and native host packages are separate prerequisites. The compilation,
Flatpak build, reimport and [relink](../../tools/rust-qa/prototype/offline/native-relink.md)
run without network access. Neither the portable reference nor the
original Flatpak is a build input.

Compare all six entries in `candidate/SHA256SUMS`, including the three
independently pinned outputs in the workflow. The recompiled editor
must contain the new `ifw_local_relink` request in the KWin blur protocol
from `wayland-protocols-plasma 0.3.12`. Require unchanged compiler units,
the unchanged worker and no marker in either original program.

**Passed on a clean hosted Ubuntu 24.04 runner.** The
[job log](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50671717954/job/156357048650)
confirms identical portable archive, Flatpak and build receipt despite
different native package lists. The full manifest matched and the modified
link succeeded. The SHA-256 of `relink.json` was
`5421c93d3399ffe116ad2da2192cfff47cbb4079604f5e18aa0a6fadb1891298`.
This job uploaded no artifacts. Only the digest of that relink record
survives in the log. This is a project-run simulation.

## Repeat without Actions

For this archived recipe only, provision an ordinary unprivileged
`runner` account with its own private `/home/runner` when setting up
the disposable Ubuntu 24.04 x64 VM. Run the following commands as that
user. The [standalone filtered](#standalone-filtered-reconstruction)
and [public](linux-public-e2845a6c.md) scripts bind the working directory
inside a namespace and do not need that host account.

Install GNU tar, xz, unzip, Git, Python 3.12, GCC, G++, binutils,
pkg-config, patch, Bubblewrap with working unprivileged user namespaces,
Flatpak, OSTree, desktop-file-utils and the Python GI, GdkPixbuf and
librsvg packages listed in the [workflow](../../.github/workflows/rust-linux-archive-replay.yaml).
Compare native versions with `candidate/native-packages.txt`. Use an
empty build path and allow space for a second copy of the desktop
target. The ordinary `offline/kit.py` procedure requires the earlier
Ubuntu userspace receipt. The current build records a native host.

Prepare three absolute paths privately. Set `input` to the original input
ZIP, `rust` to [the pinned Rust distribution](../../rust/toolchain-inputs.json)
for `x86_64-unknown-linux-gnu` and `recipe` to the workflow from `424a31d4`.
The recipe is supplied separately because the product predates its
own replay. Disconnect the VM from the network and run Bash. The fixed
working path preserves Cargo fingerprints.

```bash
set -euo pipefail
umask 077
test "$(id -u)" -ne 0
test "$HOME" = /home/runner
test -O "$HOME" && test -w "$HOME" || exit 1
export REVISION=e2845a6cfe4b4f342c2170cfa41317ab2933a243
export RUNNER_TEMP=$(mktemp -d)
export GITHUB_WORKSPACE=/home/runner/work/immich-folder-watch/immich-folder-watch
export CARGO_HOME="$GITHUB_WORKSPACE/artifacts/rust/cargo-home"
export REVIEW=artifacts/rust/combined-profile/runs/candidate OUT=artifacts/rust/candidate
echo "adffc3558d510e14ebe237774e2ec6404435b50b7af60a99e06d42df7d9d03f3  $recipe" | sha256sum --strict -c -
echo "fe4bdb4ef1df4b534fafa38f502ac096e3231ebaeda6a87cf8018693dba9c6d4  $input" | sha256sum --strict -c -
ln -s "$input" "$RUNNER_TEMP/inputs.zip"
python3 -IB - "$recipe" "$RUNNER_TEMP" <<'PY'
from pathlib import Path
import re, sys, textwrap
recipe, root = map(Path, sys.argv[1:])
steps = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', recipe.read_text(), re.M)
assert len(steps) == 5
for name, index in [('restore', 1), ('build', 3), ('compare', 4)]:
    (root / name).write_text(textwrap.dedent(steps[index]))
PY
test ! -e "$GITHUB_WORKSPACE"
mkdir -p "$(dirname "$GITHUB_WORKSPACE")"
mkdir "$GITHUB_WORKSPACE"
cd "$GITHUB_WORKSPACE"
bash -euo pipefail "$RUNNER_TEMP/restore"
mkdir -p artifacts/rust/toolchain-inputs
cp "$rust" artifacts/rust/toolchain-inputs/rust-1.100.0-x86_64-unknown-linux-gnu.tar.xz
bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu
bash -euo pipefail "$RUNNER_TEMP/build"
bash -euo pipefail "$RUNNER_TEMP/compare"
cat "$OUT/relink.json"
```

For the local trial keep the original and modified hashes, native
versions and `relink.json` privately. The recipe deletes the modified
executable at the end of the build step. For a separate local runtime
test inside the disposable VM, retain it by copying the stripped
`image` to the writable `targets` directory before the Python block
ends and copy it out of `$scratch/desktop` before the cleanup trap.
Recheck its hash against `relinkedDesktopSha256`. Use the private
[GNOME procedure](candidate-e2845a6c.md#gnome-x64) on a copy of the
reconstructed directory with only that editor replaced. Verify startup,
settings, worker connection and quit. Preserve the untouched package.

The December 21 repeat used an isolated, disconnected Linux namespace
with UID 1000 and a private `/home/runner`. A different `HOME` failed
before workspace creation. With the documented path the original archive,
Git commit and compiler matched. No new Flatpak or relink was built.

**Checked separately in Cloud.** The standalone steps through compiler
installation restored the correct commit with Rust 1.100.0 in an empty
networkless Linux namespace. Both remaining shell scripts passed `bash -n`.

The [filtered Debian trial](base64-projection-e2845a6c.md#compile-package-and-relink-the-filtered-inputs)
also completed compilation, packaging, import and relinking.

**Not run.** The full standalone Ubuntu VM trial, executing the modified
editor and an actual independent recipient's access remain open.
This job tests the original archive. It cannot establish the adequacy of
the [eventual source offer](source-duties-e2845a6c.md).

## Filtered Ubuntu check

The [first filtered replay](https://github.com/VoltKraft/immich-folder-watch/blob/754b656f14eecbafc307d56432c3186ae7a5c5a9/.github/workflows/rust-linux-archive-replay.yaml)
tests the [filtered inputs](base64-projection-e2845a6c.md) on Ubuntu 24.04.
It downloads the same original archive and two digest-pinned review files
from observer `f6ce0b79`. Only the preparation uses the unfiltered TAR
and the stored inventory. The build namespace has neither input. It
receives the projected cache and the patched loaders, recreates the
inventory and requires the original hashes for all three outputs and the
modified protocol check. No files are uploaded. Preserve the preparation
record separately from the original manifest. The manifest authenticates
the acquisition TAR, while the projected TAR has its own check.

Local execution of the restore step initially exposed a missing
`kit-sources.json` beside the helper. The corrected step passed with
the archived Git pack and matched both the projected TAR and crate
hashes. The [filtered replay at 754b656f](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50693099875/job/156424641827)
passed on a new Ubuntu 24.04 runner. The inventory, portable archive,
Flatpak, build receipt and modified Wayland relink receipt all matched
the original Ubuntu results above. The native package lists still differed.
The job produced zero downloadable artifacts. This isolates the source
change on the original Ubuntu image family. It does not explain the
different [Debian executables](base64-projection-e2845a6c.md#compile-package-and-relink-the-filtered-inputs).
To repeat the original unfiltered
comparison, use the recipe pinned in [the VM procedure](#repeat-without-actions).

## Standalone filtered reconstruction

For the [additional reduction](linux-fixtures-e2845a6c.md) use its
nine-file input set instead of the six-file selection below.
The current hosted job checks the reduced variant. The earlier
standalone Ubuntu observations below concern the six-file set.

Use the VM prerequisites [above](#repeat-without-actions). Start with a
fresh unprivileged user, default Git settings and an empty VM home.
Use an administrator-approved Bubblewrap installation that permits the
caller to create a network namespace. The hosted provisioning script
is specific to disposable GitHub runners. Disconnect the VM before the
trial. Use a private volume with enough space for two desktop target
trees and the unpacked compiler. Avoid spaces in the build path.

The operator first [stages the filtered files](source-duties-e2845a6c.md#stage-the-filtered-inputs-together).
Set `sources` to that directory, `kit` to a new private absolute path
and run the following in the review checkout. Keep this rehearsal private.
Alternatively use `linux-x64` directly from the [checked split](source-duties-e2845a6c.md#separate-the-three-x64-trials)
and skip this copy step.

```bash
set -euo pipefail
umask 077
mkdir "$kit"
cp "$sources"/{project.pack,projected.tar,base64-recipient.patch,native-x86_64.txt,LICENSE} "$kit/"
cp tools/rust-qa/prototype/offline/rebuild_filtered.sh "$kit/"
```

On the second VM use only those six files and the separately provisioned
Rust TAR.XZ. Set `kit` and `rust` to their absolute locations on that VM.
Obtain the expected script digest independently. Run from a new directory.

```bash
set -euo pipefail
umask 077
echo "68efa7796ee9fc54bc8448587a1dd99af9cda5d0fc33de1842c185ffd15c4f63  $kit/rebuild_filtered.sh" | sha256sum --strict -c -
mkdir "$HOME/trial"
cd "$HOME/trial"
bash "$kit/rebuild_filtered.sh" "$kit" "$rust"
out=artifacts/rust/candidate
sha256sum "$out"/{relink.json,modified/*}
```

The [script](../../tools/rust-qa/prototype/offline/rebuild_filtered.sh)
checks five inputs and the compiler before restoring Git. Inside the
build namespace it uses the original path independently of the VM home.
Require the inventory, portable archive, Flatpak, build record, separate
Job Notebook, Notebook compiler record and relink receipt to match.
Compare `native-observed.txt` privately when package lists differ.
Stop and preserve a failed trial if any required digest differs.

The separate `modified` directory contains the modified XML and stripped
editor for the [GNOME checks](#gnome-checks-after-reconstruction).
The hosted [workflow](../../.github/workflows/rust-linux-archive-replay.yaml)
runs this same script and checks the original six-file manifest separately.
**Passed on Ubuntu 24.04** in the [standalone run at 55732aac](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50695414250/job/156431951063).
The six-entry reference manifest and all seven result checks matched,
including the separate Notebook and its compiler record. The package
lists differed again. Both files retained for the modified trial passed
readback on the runner. No downloadable artifacts were produced.

## GNOME checks after reconstruction

**Not run on GNOME.** After either the filtered or the [public Ubuntu
build](linux-public-e2845a6c.md#disconnected-ubuntu-vm), copy these six
files privately from `artifacts/rust/candidate` to a disposable x64
machine with the [GNOME prerequisites](candidate-e2845a6c.md#gnome-x64).
Keep the relative paths, including the receipt beside the Flatpak.

- `portable/immich-folder-watch-linux-x64.tar.gz`
- `flatpak/immich-folder-watch.flatpak` and `flatpak/build.json`
- `relink.json`, `modified/immich-folder-watch` and `modified/modified.xml`

Use a fresh test account, synthetic profiles and a private home that
allows execution. Set `out` to the absolute directory containing those
paths on the GNOME host. Set `observer_dir` to the absolute path of a
clean review checkout and `review` to its independently verified full
commit ID. Use the same observer version as for preparation. Start
each session with this block in Bash.

```bash
set -euo pipefail
umask 077
test "$(git -C "$observer_dir" rev-parse HEAD)" = "$review"
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
qa="$observer_dir/tools/rust-qa/prototype"
portable_tar="$out/portable/immich-folder-watch-linux-x64.tar.gz"
bundle="$out/flatpak/immich-folder-watch.flatpak"
results=$(mktemp -d "$HOME/gnome-XXXXXXXX")
(
  cd "$out"
  sha256sum --strict -c - <<'SUMS'
3dbf1289448fd81513c9a674582526973a0a8cace5555c10b3078ecc4952dd08  portable/immich-folder-watch-linux-x64.tar.gz
33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8  flatpak/build.json
307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713  flatpak/immich-folder-watch.flatpak
5421c93d3399ffe116ad2da2192cfff47cbb4079604f5e18aa0a6fadb1891298  relink.json
SUMS
)
```

For the original packages, repeat the [separate import check](linux-public-e2845a6c.md#check-a-rebuilt-flatpak-without-the-actions-archives)
on a corrected Flatpak importer and retain the report. Run the [GNOME x64 block](candidate-e2845a6c.md#gnome-x64)
starting at `mkdir "$results/linux"`. Skip the private archive setup.
Keep the baseline results. For the modified editor, repeat the setup
above in a fresh session and run the following with Python 3.11 or later.

```bash
tar -xzf "$portable_tar" -C "$results"
app="$results/immich-folder-watch-linux-x64"
(cd "$app" && sha256sum --strict -c SHA256SUMS)
test "$(cat "$app/REVISION.txt")" = "$revision"
install -m 700 "$out/modified/immich-folder-watch" "$app/immich-folder-watch"
/usr/bin/python3 -IB - "$out" "$app" <<'PY'
import hashlib, json, sys
from pathlib import Path
out, app = map(Path, sys.argv[1:])
receipt = json.loads((out / 'relink.json').read_bytes())
for path, field in [(app / 'immich-folder-watch', 'relinkedDesktopSha256'),
                    (app / 'immich-folder-watch-worker', 'workerSha256'),
                    (out / 'modified/modified.xml', 'modifiedXml')]:
    with path.open('rb') as src:
        digest = hashlib.file_digest(src, 'sha256').hexdigest()
    if digest != receipt[field]:
        raise SystemExit(f'Unexpected digest for {path.name}')
    print(digest, path.name)
PY
/usr/bin/python3 -B "$qa/gnome_desktop.py" \
  --exe "$app/immich-folder-watch" --output "$results/modified-session" \
  --check-chooser --check-tray
```

Verify chooser access, job handling, hide, reopen and quit. Preserve
the modified session evidence apart from the baseline. The original
manifest applies only before the substitution. Keep the three hashes
with `relink.json` and repeat the [Notebook relink](notebook-recipient-e2845a6c.md#rebuild-and-relink)
independently. Hosted success does not establish independent access, native execution,
source completeness or permission to distribute the files.
