# Private base64 source replacement at e2845a6c

The [archived Linux x64 input](candidate-e2845a6c.sha256) contains the original
`base64-0.23.1.crate`, including a promotional image and README passage.
The compiler directories already omit both. A separate [staging check](../../tools/rust-qa/prototype/offline/base64_projection.py)
reused the [reviewed YAML filter](rw02-yaml.md#reviewed-inputs-and-corresponding-sources)
and [deterministic crate writer](../../tools/rust-qa/kit_sources.py).
It changed one of 486 TAR members and retained the other 485 byte for byte.
Keep the original archives and the historical recipe intact.

| Evidence | SHA-256 |
| --- | --- |
| Original TAR, 111,226,880 bytes | `c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b` |
| Combined inventory | `f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2` |
| Original registry identity | `ac07cdecf99051d9a5238b80f35af32cdeba5b336e55d957b318b50137e18da5` |
| Trial crate, 440,373 bytes | `2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b` |
| Compiler file map | `1d1ab85ec3be094c4f0aeb79301b51a72f40f98ab8493cdc015f8e7822bce475` |
| Trial TAR, 111,575,040 bytes | `ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e` |

Python 3.12 and 3.13 produced identical trial TARs. The 38 remaining files
matched the archived compiler file map and the two recorded transformations.
An independent comparison also matched all 38 files in each of five local
GUI and three worker directory trees, excluding generated Cargo checksums.
The trial removes `icon_CLion.svg` and exactly the image link and endorsement
from the README. A JetBrains IDE comment in `.gitignore` remains intact.
The module checks the two upstream license files as part of the complete tree.

## Repeat the private check

Start at the observer root on Linux after [transfer verification](candidate-e2845a6c.md#verify-the-transfer).
Keep `area` and `revision` from that procedure. Use Python 3.12 or 3.13,
Bash, unzip and a new private directory on a filesystem with hard links.
Allow about 250 MiB free. No network, compiler or media are required.

```bash
set -euo pipefail
umask 077
trial=$(mktemp -d)
kit="$area/archives/rust-linux-inputs-x86_64-$revision.zip"
echo "fe4bdb4ef1df4b534fafa38f502ac096e3231ebaeda6a87cf8018693dba9c6d4  $kit" | sha256sum --strict -c -
unzip -q "$kit" candidate/originals.tar combined-profile/runs/candidate/inventory.json -d "$trial"
offline=tools/rust-qa/prototype/offline
python3 -IB -m unittest discover -s "$offline" -p test_base64_projection.py
python3 -IB "$offline/base64_projection.py" "$trial/candidate/originals.tar" \
  "$trial/combined-profile/runs/candidate/inventory.json" "$trial/projected.tar" > "$trial/check.json"
sha256sum "$trial/candidate/originals.tar" "$trial/projected.tar"
```

Expect eight tests on Linux, the two distinct TAR hashes above and
`unchangedMembers=485`. The output path must be new. Keep
`distributionApproved=false` and `rebuilt=false`.

## Offline recipient preparation

The original [worker](../../tools/rust-qa/workspace_http.py) and
[GUI](../../tools/rust-qa/combined-profile/sources.py) loaders both rejected
the trial crate alone with `original archive checksum mismatch` in isolated
offline caches. Their YAML filter expects the original archive. The
[recipient patch](../../tools/rust-qa/prototype/offline/base64-recipient.patch)
keeps the original lock identity and requires the derived crate, the
reviewed YAML change record and the matching file map. It also checks
the GUI cache, graph reader and notice source independently. The first
trial without the graph reader change failed the Cargo lock comparison.

For the private comparison, extract **only** the commit pack beside
the new TAR and patch. Keep the unfiltered data outside the recipient
environment. Supply a verified Rust 1.100.0 Linux x64 toolchain with
Cargo and rustfmt, Python 3.13, Git, GNU tar and patch. On the producer
use the variables above.

```bash
mkdir "$trial/recipient"
unzip -p "$kit" candidate/project.pack > "$trial/recipient/project.pack"
cp "$offline/base64-recipient.patch" "$trial/projected.tar" "$trial/recipient/"
```

On a disconnected Linux x64 host set `kit` to this three-file directory
and `toolchain` to the verified Rust installation, both absolute paths.
Start in a new private empty directory with at least 3 GiB free.
Use an empty home and no existing Cargo caches.

```bash
set -euo pipefail
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
(cd "$kit" && sha256sum --strict -c - <<'SUMS'
c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  project.pack
ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e  projected.tar
f94e459327b1ad9375db34792a3a1cdeb6578f651a668cd2db325d1f9aab142b  base64-recipient.patch
SUMS
)
git init --quiet --template=
printf '%s\n' "$revision" > .git/shallow
git index-pack --stdin < "$kit/project.pack"
git checkout --quiet --detach "$revision"
git fsck --full --no-dangling
tar -xf "$kit/projected.tar"
git apply --check "$kit/base64-recipient.patch"
git apply "$kit/base64-recipient.patch"
mkdir tools/rust-qa/gui/artifacts
ln -s "$toolchain" artifacts/rust/toolchain
export PATH="$PWD/artifacts/rust/toolchain/bin:/usr/bin:/bin"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home" CARGO_NET_OFFLINE=true
python3 -B tools/rust-qa/workspace_sources.py x86_64-unknown-linux-gnu > worker.json
python3 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
python3 -B tools/rust-qa/native-notice-input.py cache
out=artifacts/rust/combined-profile/runs/candidate
python3 -B tools/rust-qa/combined-profile/run.py --output "$out"
(cd "$out" && sha256sum --strict -c - <<'SUMS'
f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2  inventory.json
54c5703ec9c1f978c1a6f50d91b735e2d8a02afadb89b9ae6498f55349ce5a42  profile.json
87ed9cb70972ab51a69b4d8b88506ee890033ef853e3c3090da910f004983781  source-trees.json
SUMS
)
```

**Executed on Linux x64.** A fresh Bubblewrap namespace saw only loopback,
host utilities, a read-only mount of the pinned Rust installation at the
toolchain path and the three files above. Neither the producer checkout
nor the original Cargo cache was mounted. Git verification, worker and
GUI preparation, and the notice check of 472 archives passed with zero
downloads. All 15 comparison files matched the original SHA-256 values,
including the three records above and three graph files per target. The
sixteenth file, `result.json`, records the changed reader sources and the
new execution context. Its digest differed as expected.

The patch applies only in a disposable copy. The trial leaves the historical
eleven-projection inventory unchanged. Keep the extra transformation record
and patch alongside the new TAR. The [separate compilation](#compile-package-and-relink-the-filtered-inputs)
below tests this patch. The [combined staging check](source-duties-e2845a6c.md#stage-the-filtered-inputs-together)
and [Windows replay](windows-filtered-e2845a6c.md) now cover the same
filtered crate. The original acquisition jobs still produce the historical
layout. Recipient confirmation is pending.
No trial TAR was distributed. Review earlier access and the
[remaining source obligations](source-duties-e2845a6c.md) separately.

## Repeat source checks after Git staging

The first recipient patch passed the combined inventory but failed the next
`checked_sources()` call. The packager stages a new `git archive`, which
restored the old GUI reader and rejected the replacement. The revised patch
requires the exact commit and Git archive, then copies only five Python
readers with fixed SHA-256 values to this temporary tree. The original
Rust sources and Cargo locks stay unchanged. Keep the patch digest beside
the Git archive digest since the latter covers only committed files.

Continue in the same disconnected directory. The following comparison uses
only the source checks up to the consumer graph. It invokes no compilation.

```bash
python3 -IB - "$revision" <<'PY'
import hashlib, json, os, runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path("tools/rust-qa/prototype").resolve()))
import build_linux as build

target = "x86_64-unknown-linux-gnu"
with build.staging_directory("ifw-prototype-build-e2845a6c") as work:
    src = work / "source"
    env = dict(os.environ, CARGO_HOME=str(work / "cargo"), CARGO_NET_OFFLINE="true")
    (work / "cargo").mkdir()
    archive = build.stage_source(sys.argv[1], src, work)
    assert archive == "aab4f285ef1b49e7c6ea249b545df9b15a9c5ff55fa5663998b9ea92b653c141"
    build.run([sys.executable, "-B", str(src / "tools/rust-qa/check-toolchain.py"), target], src, env)
    registry, inputs = build.checked_sources(src, work, env, target)
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    assert digest == "a05348a173abae8e1a1d25766dea5aeb215c518d903fb4454aa13ea4e038245c"
    graph = runpy.run_path(str(src / "tools/rust-qa/desktop-consumer/graph.py"))
    graph["verify"](target, env, str(build.CACHE / "toolchain/bin/cargo"), registry)
PY
```

The two expectations come from `gitArchiveSha256` and the sorted JSON
encoding of `sources` in the original x64 portable `compiler.json`.
Both matched after temporary staging. The staged compiler check and Job
Notebook graph passed in the same networkless namespace after all four
combined graph comparisons. Eight tests passed on each of Python 3.12
and 3.13, including the refusal of an altered reader.

## Compile, package and relink the filtered inputs

**Passed in the disconnected Debian 13 x64 simulation.** The build used
the three inputs above, no project checkout or host Cargo cache, and the
verified Rust 1.100.0 toolchain. A second clean preparation supplied
the identical inventory to the Flatpak packager. Reimport and the
modified Wayland link succeeded. Preserve the following as separate
measurements from the [original Ubuntu reconstruction](linux-recipient-e2845a6c.md).

| Debian result | SHA-256 or OSTree commit |
| --- | --- |
| Portable TAR | `3b7cbe641b3fc880e99987a5f481565a91b4b495639b41b78e3733662e9fb38e` |
| Compiler receipt | `790a51207d4570348a98c05354c5f622dd0eb927534a30eee56ae62cdd6079c6` |
| Flatpak | `abff36f984d2bb7334070787830c32154dd57b9a2e8801d8b332712e77d53a5a` |
| Reimported commit | `dc8954bdfbc02247ec186575fd05c132f9803c4e50b64a38111231a87ccd77ee` |
| Editor | `ca19c06e91b99960fdc59b2d934e083b0e40c3ce214750d0a9dda6bd7a9415ca` |
| Relinked editor | `b75afd8901ee81b2ac6ff3902233a67ee9150617ae62e862cdf0118ec0a008b3` |
| Worker before and after relinking | `d8bbf9a637e7575e91a3f703d4996408caa58ae96b0ccfadbb98bac4f7a254fc` |
| Relink receipt | `438b170ee921481bac71a689be34a1525bedf03576084a185dac110c63c31ac3` |

The KWin blur marker appeared at zero-based offset 2,111,904 in the
changed editor only. All 290 editor compiler units matched. Compared
with the Ubuntu originals, both executables differ. Only `executables`
changed in the compiler JSON. The locks, source identities, Git archive,
compiler units, toolchain and runtime requirements matched. Of 1,940
notice members, 1,938 matched byte for byte. The only JSON changes were
the four program and compiler digest fields in `manifest.json` and
the document namespace, two checksums and two compiler receipt references
in `portable.spdx.json`. The guide, project license and revision matched.
The host, paths and source inputs changed together. The [Ubuntu repetition](linux-recipient-e2845a6c.md#filtered-ubuntu-check)
matched the original package hashes. The Debian differences remain
unattributed.

To repeat, use the same disconnected preparation at `/work` with only
loopback and the [host prerequisites](linux-recipient-e2845a6c.md#repeat-without-actions).
Mount the verified toolchain read-only at `/work/artifacts/rust/toolchain`
and provide a fresh writable `/results`. Reserve space for two copies of
the desktop target. Supply the verified workflow from `424a31d4` at
`$recipe`. Only its Python relink check is used. Work in a disposable
tree. Keep the two original targets until the comparison is complete.

```bash
set -euo pipefail
cd /work
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
export PATH="$PWD/artifacts/rust/toolchain/bin:/usr/bin:/bin"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home" CARGO_NET_OFFLINE=true
proto=tools/rust-qa/prototype
inventory=artifacts/rust/combined-profile/runs/candidate/inventory.json
python3 -B "$proto/build_linux.py" "$revision" --arch x86_64 --jobs 4 --consumer \
  --replay-stage ifw-prototype-build-e2845a6c --notices "$inventory" --output /results/portable
archive=/results/portable/immich-folder-watch-linux-x64.tar.gz
read -r digest _ < <(sha256sum "$archive")
python3 -B "$proto/flatpak/build.py" --revision "$revision" --arch x86_64 \
  --archive "$archive" --sha256 "$digest" --notices "$inventory" --output /results/flatpak
python3 -IB - "$recipe" <<'PY'
import hashlib, sys, textwrap
from pathlib import Path
recipe = Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(recipe).hexdigest() == "adffc3558d510e14ebe237774e2ec6404435b50b7af60a99e06d42df7d9d03f3"
code = recipe.decode().split("<<'RELINK'\n", 1)[1].split("\n          RELINK", 1)[0]
raw = textwrap.dedent(code).encode()
assert hashlib.sha256(raw).hexdigest() == "a01127fb46864aaeef54c1be28e4e275d5c5497f5bd9d2500edbd592678eefb3"
with Path("/results/relink.py").open("xb") as f:
    f.write(raw)
PY
export CARGO_TARGET_DIR="$PWD/artifacts/rust/prototype-release-target/desktop"
export IFW_BUILD_REVISION="$revision" CARGO_INCREMENTAL=0
test ! -e "$CARGO_TARGET_DIR.original"
mv "$CARGO_TARGET_DIR" "$CARGO_TARGET_DIR.original"
cp -a --reflink=auto "$CARGO_TARGET_DIR.original" "$CARGO_TARGET_DIR"
python3 -IB /results/relink.py "$revision" /results > /results/relink.json
sha256sum "$archive" /results/flatpak/immich-folder-watch.flatpak /results/relink.json
```

The local repetition above combines the two steps on a host with both
tool sets. The actual run used separate isolated roots for compilation
and Flatpak tools. Keep these QA outputs private. Neither running a
modified installed desktop nor delivery through an independent recipient
channel was tested.
