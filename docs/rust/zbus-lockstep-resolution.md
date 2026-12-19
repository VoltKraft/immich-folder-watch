# Removing zbus-lockstep from the desktop build

**Use the upstream AT-SPI test gating for the next dependency review.**
[AT-SPI change 377](https://github.com/odilia-app/atspi/commit/c1c855f27e52c71b0649b63469c6b4be6b28f804)
moves both lockstep dependencies to development and gates all five
validation attributes on `test`. The [merged manifest](https://github.com/odilia-app/atspi/blob/c1c855f27e52c71b0649b63469c6b4be6b28f804/atspi-common/Cargo.toml)
and the [published 0.13.0 source](https://github.com/odilia-app/atspi/blob/f486755b9bf993613f63a779133aafc54925004a/atspi-common/Cargo.toml)
offer Apache-2.0 or MIT. For this backport select MIT and retain
[Tait Hoyem's original notice](https://github.com/odilia-app/atspi/blob/c1c855f27e52c71b0649b63469c6b4be6b28f804/atspi-common/LICENSE-MIT.txt)
and the existing package notices. The [registry entries](https://index.crates.io/at/sp/atspi-common)
checked for 0.13.0 and 0.14.0 both list normal dependencies. Neither
version alone removes them. The trial changed only a disposable copy.

## Why the current grant stays open

The [original macro](https://github.com/TTWNO/zbus-xml-match/blob/a9503a385078a533e74b6940fd8f2825b32b91c3/src/lib.rs)
has no explicit license in its repository at that revision. The
[history and author acknowledgement](cargo-source-history-1782c07f.md#history-of-zbus-lockstep)
and the [later contribution](https://github.com/luukvanderduim/zbus-lockstep/pull/8)
support the provenance. The latter changes argument handling and a macro.
It contains no explicit retroactive grant for the first implementation.
A way to retain the current sources would be to obtain and archive an
explicit permission from the relevant rights holders that identifies
the inherited revision and covers modification and redistribution of
the original and derived code, including source kits, under MIT. No
request was sent. Keep `zbus-lockstep 0.5.2` at `NOASSERTION` for
`07e3a7ef`. The [separate macros crate](cargo-notice-review-982ec3a9.md#source-decisions)
already has a source decision.

The [current link evidence](cargo-notice-review-07e3a7ef.md#compiler-and-link-observations)
shows a host library, a host procedural macro and a target library
for each Linux editor. LLD did not read the x64 target archive.
The ARM64 observation is a compiler receipt only. Neither Windows
program nor either Linux worker compiled the crates. The
[attribute implementation](https://github.com/luukvanderduim/zbus-lockstep/blob/9bda5264dfe1dc7eaa7738f839ff977315c31b84/zbus-lockstep-macros/src/lib.rs#L100-L276)
reads XML during compilation and emits a test behind `cfg(test)`.
The existing host path therefore still matters.

**The Windows source kit also includes both archives.** The two Linux
`candidate/originals.tar` files and `windows-x64-sources.tar` contained
the following identical bytes. Keep all three source kits private.

| Crate | SHA-256 |
| --- | --- |
| zbus-lockstep 0.5.2 | `6998de05217a084b7578728a9443d04ea4cd80f2a0839b8d78770b76ccd45863` |
| zbus-lockstep-macros 0.5.2 | `10da05367f3a7b7553c8cdf8fa91aee6b64afebe32b51c95177957efc47ca3a0` |

After [authenticating the original archives](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
run this read-only comparison from the repository root in Bash. Expect
two matching hashes per TAR.

```bash
set -euo pipefail
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
for kit in "$area"/rust-linux-inputs-*/candidate/originals.tar "$area/windows-x64-sources/windows-x64-sources.tar"; do
  for crate in zbus-lockstep zbus-lockstep-macros; do
    tar -xOf "$kit" --wildcards "*/$crate-0.5.2.crate" | sha256sum
  done
done
```

## Isolated backport trial

Use Linux x64, Bash, Python 3.11+, dbus-daemon and the
[verified Cloud inputs](codex-cloud.md#run-checks) at `f2ace43a`,
including Rust 1.100.0, the reconstructed font and text inputs and
the reviewed GUI registry. Use a fresh private executable filesystem
with at least 3 GiB free. The first Cargo command can update only the
copied desktop lock. The transformed compiler tree has its own digest.
The package checksum continues to identify the published archive.

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
r=$PWD/artifacts/rust/gui-registry/6a169a3b2c15a259d24ee23f10fc4625876808ae121e2edd15469ab1e96d0478/registry/src/reviewed
p=$(mktemp -d "$PWD/artifacts/rust/lockstep-trial-XXXXXXXX")
echo "$p"
export HOME="$p/home" CARGO_HOME="$p/cargo" CARGO_TARGET_DIR="$p/target"
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=3
mkdir -p "$HOME" "$CARGO_HOME" "$p/review" "$p/tools/rust-qa/gui/"{artifacts,src}
cp -R rust "$p/"
cp -R tools/rust-qa/gui/artifacts/{fonts,text} "$p/tools/rust-qa/gui/artifacts/"
cp tools/rust-qa/gui/src/tray-icon.argb "$p/tools/rust-qa/gui/src/"
for d in "$r"/*; do
  case "${d##*/}" in zbus-lockstep-*|atspi-common-*|zbus_xml-*) continue;; esac
  ln -s "$d" "$p/review/"
done
cp -R "$r/atspi-common-0.13.0" "$p/review/"
cd "$p"
python3 -IB - <<'PY'
from pathlib import Path
import json, hashlib, re
crate = Path('review/atspi-common-0.13.0')
receipt = crate / '.cargo-checksum.json'
checked = json.loads(receipt.read_bytes())
def sha(b):
    return hashlib.sha256(b).hexdigest()
def canonical(hashes):
    return sha((json.dumps(hashes, sort_keys=True, separators=(',', ':')) + '\n').encode())
assert checked['package'] == '20c5617155740c98003016429ad13fe43ce7a77b007479350a9f8bf95a29f63d'
assert canonical(checked['files']) == 'de4b8b3f2ca1406f1dcdd1400e8a5944bca83b63d09e337d5cb8b6811eddf0d2'
for name, old in checked['files'].items():
    f = crate / name
    data = f.read_bytes()
    assert sha(data) == old
    if name == 'Cargo.toml':
        data = data.replace(b'[dependencies.zbus-lockstep', b'[dev-dependencies.zbus-lockstep')
    if name.endswith('.rs'):
        data = data.replace(b'use zbus_lockstep_macros::validate;\n', b'')
        data = re.sub(rb'^#\[(validate\(.*\))\]$', rb'#[cfg_attr(test, zbus_lockstep_macros::\1)]', data, flags=re.M)
    if sha(data) != old:
        print(name, sha(data))
        f.write_bytes(data)
        checked['files'][name] = sha(data)
assert canonical(checked['files']) == '85f12248805563357ddc009719749a8581cd629e4016ddd2d6fa7241da5df419'
receipt.write_text(json.dumps(checked, sort_keys=True, indent=2) + '\n')
PY
trial_desktop() {
  local cmd="$1"
  shift
  cargo "$cmd" --offline --manifest-path rust/desktop/Cargo.toml \
    --config 'source.crates-io.replace-with="local"' --config "source.local.directory=\"$p/review\"" "$@"
}
trial_desktop tree --target x86_64-unknown-linux-gnu -i atspi-common
echo 'a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f  rust/desktop/Cargo.lock' | sha256sum -c -
for target in x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu x86_64-pc-windows-msvc aarch64-pc-windows-msvc; do
  trial_desktop tree --locked --target "$target" --edges normal,build --prefix none --format '{p}' >"$target.tree"
  if grep -E '^(zbus-lockstep(-macros)?|zbus_xml) ' "$target.tree"; then exit 1; fi
  awk '{print $1, $2}' "$target.tree" | sort -u | wc -l
done
trial_desktop test --locked -- --test-threads=1
trial_desktop test --locked -- --ignored --test-threads=1
trial_desktop build --locked
```

## Outcome and adoption checks

The comparison removed exactly `zbus-lockstep 0.5.2`,
`zbus-lockstep-macros 0.5.2` and `zbus_xml 5.2.1` from the desktop
lock. Both Linux normal/build graphs went from 240 to 237 distinct
name/version pairs. Both Windows graphs stayed at 142. Linux still
uses `accesskit_unix 0.24.1` through `accesskit_winit`, `egui-winit`
and `eframe`. The updated `atspi-common` serves the AccessKit adapter,
`atspi` and `atspi-proxies`. The XML checks remain available for
upstream AT-SPI tests. Running those tests would require the original
development dependencies.

The Linux x64 debug editor built offline with the transformed
directory source. All 133 ordinary desktop tests passed. The one
ignored portal test passed separately with a private D-Bus daemon.
The existing egui deprecation warning remained. The first path-based
trial lacked the three extra fonts and tray icon. After copying those
assets it also passed. A second tree replay reproduced the transformed
digest, lock and counts.

For a real candidate, prefer a compatible published AT-SPI version
incorporating the merged change when available. Otherwise follow the
[reviewed adapter reconstruction](../../tools/rust-qa/gui/flatpak-accessibility/accesskit_source.py)
for the five changed files. Pin the original archive, patch and compiler
tree separately and record the modified source and date. Verify the
[GUI registry receipt](../../tools/rust-qa/gui/startup/vendor.py) and
update all four locks together under `rust/desktop`, `tools/rust-qa/gui`,
`tools/rust-qa/desktop-consumer` and `tools/rust-qa/combined-profile`.
Repeat all compiler, feature, source, notice, SPDX and offline rebuild
checks. Retain the [historical acknowledgement](../../tools/rust-qa/combined-profile/source_notices.py)
for the old inputs. For new inputs require verified absence of the
lockstep crates from compiler units and **all** distributed archives,
including Windows source kits. Check the original AT-SPI MIT text and
the transformation record in the new inventory.

No production dependency, workflow or package changed in this trial.
The release builds, native GNOME screen reader and Flatpak bus tests,
Windows runtime, ARM64 execution and recipient rebuilds were not run
for the backport. The trial does not change the 271-key historical
review or close RI-AC09.
