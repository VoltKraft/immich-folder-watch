#!/usr/bin/env bash
# Private e2845a6c trial. Start offline in a new empty directory on Ubuntu 24.04 x64.
set -euo pipefail
umask 077
[[ $# == 2 && $(uname -sm) == 'Linux x86_64' && -z $(ls -A) ]] || {
    echo 'Expected an empty Linux x64 build directory and two arguments: source directory and Rust TAR.XZ' >&2
    exit 2
}
kit=$(realpath -e -- "$1")
[[ -d $kit && -f $2 && ! -L $2 ]]
rust=$(realpath -e -- "$2")
REVISION=e2845a6cfe4b4f342c2170cfa41317ab2933a243
REVIEW=artifacts/rust/combined-profile/runs/candidate
OUT=artifacts/rust/candidate
workspace=/home/runner/work/immich-folder-watch/immich-folder-watch
(
    cd "$kit"
    for file in project.pack base64-recipient.patch projected.tar native-x86_64.txt LICENSE; do
        [[ -f $file && ! -L $file ]]
    done
    sha256sum --strict --check - <<'INPUTS'
c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  project.pack
f94e459327b1ad9375db34792a3a1cdeb6578f651a668cd2db325d1f9aab142b  base64-recipient.patch
1b3e9c8e521f95bd4265dd1f93029e635aa5407b666a7e33333c7ca7b713cd41  native-x86_64.txt
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
INPUTS
)
# The archive selects the only valid set of additional readers.
projection=$(sha256sum "$kit/projected.tar" | cut -d' ' -f1)
patches=(fixture-recipient.patch recipient_inventory.patch linux-fixtures.patch)
case "$projection" in
    ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e)
        for file in "${patches[@]}"; do [[ ! -e $kit/$file && ! -L $kit/$file ]]; done
        reduced=no ;;
    bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a)
        (
            cd "$kit"
            for file in "${patches[@]}"; do [[ -f $file && ! -L $file ]]; done
            sha256sum --strict --check - <<'READERS'
02104fd6c7c377111972a0f5d6a73b2e492a83b0e8f622b3ec26953b13765e40  fixture-recipient.patch
dd82a11e80a49694b783d100849b6a2c8bb6478f3bd230d970b04de3e9871ac2  recipient_inventory.patch
b18b9a5a4c0f7c932a1668508a0afb9f92e71dccdea7ff3dc0bb3cd19193c353  linux-fixtures.patch
READERS
        )
        reduced=yes ;;
    *) echo 'Different projected source archive' >&2; exit 1 ;;
esac
echo "Linux source TAR $projection"
echo "98ee6bec240e1cfe944f17e7092412dc5ef6e008484bb668c6936d35a7d15acd  $rust" | sha256sum --strict --check
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init --quiet --template=
printf '%s\n' "$REVISION" > .git/shallow
git index-pack --stdin < "$kit/project.pack"
git checkout --quiet --detach "$REVISION"
git fsck --full --no-dangling
git diff --exit-code HEAD
git apply --check "$kit/base64-recipient.patch"
git apply "$kit/base64-recipient.patch"
if [[ $reduced == yes ]]; then
    git apply --exclude=tools/rust-qa/prototype/gnullvm.py "$kit/fixture-recipient.patch"
    git apply "$kit/recipient_inventory.patch"
    git apply "$kit/linux-fixtures.patch"
fi
tar -xf "$kit/projected.tar"
echo "2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b  artifacts/rust/cargo-home/registry/cache/reviewed/base64-0.23.1.crate" | sha256sum --strict --check
test ! -e "$REVIEW"
test ! -e "$OUT"
mkdir tools/rust-qa/gui/artifacts

mkdir -p artifacts/rust/toolchain-inputs
cp "$rust" artifacts/rust/toolchain-inputs/rust-1.100.0-x86_64-unknown-linux-gnu.tar.xz
bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu
dpkg-query -W > native-observed.txt
if cmp -s "$kit/native-x86_64.txt" native-observed.txt; then
    echo "Native package lists match"
else
    echo "Native package lists differ"
fi

test "$(git rev-parse HEAD)" = "$REVISION"
test ! -e artifacts/rust/prototype-release-target
# Both Cargo fingerprints and the source directory must match the ordinary build.
bwrap --unshare-all --clearenv --die-with-parent --new-session \
  --ro-bind /usr /usr --ro-bind /etc /etc \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run --dir /var/tmp --dir /tmp/home \
  --ro-bind "$PWD" "$workspace" --bind "$PWD/artifacts/rust" "$workspace/artifacts/rust" \
  --bind "$PWD/tools/rust-qa/gui/artifacts" "$workspace/tools/rust-qa/gui/artifacts" \
  --setenv HOME /tmp/home --setenv TMPDIR /tmp --setenv LANG C.UTF-8 \
  --setenv PATH "$workspace/artifacts/rust/toolchain/bin:/usr/bin:/bin" \
  --setenv CARGO_HOME "$workspace/artifacts/rust/cargo-home" --setenv CARGO_NET_OFFLINE true \
  --chdir "$workspace" -- /bin/bash -euo pipefail -s -- "$REVISION" "$REVIEW" "$OUT" "$reduced" <<'OFFLINE'
revision=$1 review=$2 out=$3 reduced=$4
umask 022
/usr/bin/python3 -B -c 'import socket; assert {name for _, name in socket.if_nameindex()} == {"lo"}'
/usr/bin/python3 -B tools/rust-qa/workspace_sources.py x86_64-unknown-linux-gnu > /dev/null
/usr/bin/python3 -B -c 'import runpy; runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"](False)'
/usr/bin/python3 -B tools/rust-qa/native-notice-input.py cache
/usr/bin/python3 -B tools/rust-qa/combined-profile/run.py --output "$review"
echo "f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2  $review/inventory.json" | sha256sum --strict --check
if [[ $reduced == yes ]]; then
    echo "d64631b3ce4e9cd1b1ddc1f2b88472e2115e6d91826c2095ca5659f3f8f56db4  $review/recipient-trees.json" | sha256sum --strict --check
fi
proto=tools/rust-qa/prototype
/usr/bin/python3 -B "$proto/build_linux.py" "$revision" --arch x86_64 --consumer \
  --replay-stage "ifw-prototype-build-${revision:0:8}" \
  --notices "$review/inventory.json" --output "$out/portable"
if [[ $reduced == yes ]]; then
    # Derived from the original reports by changing only the reviewed registry digest.
    (cd "$out/portable" && sha256sum --strict --check - <<'RECEIPTS'
65ee75b2d07eabd19480b47eae7dde41e31d1ec70391b505b750bbce9ddb53ca  recipient-compiler.json
ad9e0bed1ab5bb8563c26251890a69e198750f5358ba5afe80131c01adea368a  recipient-consumer-compiler.json
RECEIPTS
    )
fi
archive="$out/portable/immich-folder-watch-linux-x64.tar.gz"
read -r digest _ < <(sha256sum "$archive")
/usr/bin/python3 -B "$proto/flatpak/build.py" --revision "$revision" --arch x86_64 \
  --archive "$archive" --sha256 "$digest" --notices "$review/inventory.json" --output "$out/flatpak"
OFFLINE

# The ordinary archives are complete. Give the replacement build a private
# copy of the desktop target at the original path so Cargo can reuse it.
(cd "$OUT"
sha256sum --strict --check - <<'SUMS'
3dbf1289448fd81513c9a674582526973a0a8cace5555c10b3078ecc4952dd08  portable/immich-folder-watch-linux-x64.tar.gz
33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8  flatpak/build.json
307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713  flatpak/immich-folder-watch.flatpak
2424ccc7cbca2e97e16aad626c22692d3332252a89ae90c87a888192464d32f8  portable/job-notebook
a4dad3b5de690db55522f2220e761a4d03f5fcc96188260cc2af5835c6e226d6  portable/consumer-compiler.json
SUMS
)
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
targets="$workspace/artifacts/rust/prototype-release-target/desktop"
cp -a --reflink=auto artifacts/rust/prototype-release-target/desktop "$scratch/desktop"
bwrap --unshare-all --clearenv --die-with-parent --new-session \
  --ro-bind /usr /usr --ro-bind /etc /etc \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run --dir /var/tmp --dir /tmp/home \
  --ro-bind "$PWD" "$workspace" --bind "$scratch/desktop" "$targets" \
  --setenv HOME /tmp/home --setenv TMPDIR /tmp --setenv LANG C.UTF-8 \
  --setenv PATH "$workspace/artifacts/rust/toolchain/bin:/usr/bin:/bin" \
  --setenv CARGO_NET_OFFLINE true --setenv CARGO_INCREMENTAL 0 \
  --setenv CARGO_TARGET_DIR "$targets" --setenv IFW_BUILD_REVISION "$REVISION" \
  --chdir "$workspace" -- /usr/bin/python3 -IB - "$REVISION" "$OUT" > "$OUT/relink.json" <<'RELINK'
import json, os, shutil, socket, subprocess, sys, tarfile
from pathlib import Path
qa = Path.cwd() / 'tools/rust-qa'
sys.path[:0] = [str(qa / 'prototype/offline'), str(qa / 'prototype'), str(qa)]
import build_linux, portable_units, relink
from gui.startup import vendor
from package import NAMES, linux_image
from rebuild import ARCHIVE, TARGET, digest

assert {name for _, name in socket.if_nameindex()} == {'lo'}
revision, output = sys.argv[1:]
base = Path(output).resolve() / 'portable'
archive = base / ARCHIVE
editor, worker = NAMES
with tarfile.open(archive, 'r:gz') as package:
    for name in (editor, worker, 'compiler.json'):
        assert package.extractfile('immich-folder-watch-linux-x64/' + name).read() == (base / name).read_bytes()
receipt = json.loads((base / 'compiler.json').read_bytes())
assert receipt['revision'] == revision and receipt['target'] == TARGET
assert receipt['userspace']['name'] == 'native host'
original = {name: digest(base / name) for name in NAMES}
assert all(receipt['executables'][name]['sha256'] == original[name] for name in NAMES)
marker = relink.MARKER.encode()
assert all(marker not in (base / name).read_bytes() for name in NAMES)
registry = vendor.compiler_directory(build_linux.CACHE / 'assessment-cache/registry')
with build_linux.staging_directory('ifw-prototype-build-' + revision[:8]) as work:
    source = work / 'source'
    assert build_linux.stage_source(revision, source, work) == receipt['gitArchiveSha256']
    manifest = source / 'rust/desktop/Cargo.toml'
    lock = manifest.with_name('Cargo.lock')
    assert digest(lock) == receipt['locks']['desktop/Cargo.lock']
    expected = relink.lock(lock)
    key, = [k for k in expected if k[0] == relink.PACKAGE]
    crate = registry / '-'.join(key)
    changed = shutil.copytree(crate, source / 'local-dependency')
    xml = changed / relink.XML
    before = digest(xml)
    assert before == 'a8a8aaf9f9284d55960b0ca628469cd7c06646a5d69c5362a03a525f0ea773b7'
    anchor = b'  </interface>'
    request = b'      <request name="' + marker + b'"/>\n'
    xml.write_bytes(xml.read_bytes().replace(anchor, request + anchor, 1))
    after = digest(xml)
    assert after == 'ebab98a2daa26c8932884887358e4d00c7f47f1e03069adb02d943ecc37e399c'
    tree = relink.source_tree(changed)
    checksum = expected[key].pop('checksum')
    assert expected[key].pop('source') == 'registry+https://github.com/rust-lang/crates.io-index'
    targets = Path(os.environ['CARGO_TARGET_DIR'])
    roots = zip((source, registry, targets.parent), receipt['userspace']['remappedPaths'], strict=True)
    env = dict(os.environ, CARGO_HOME=str(work / 'cargo'), CC='/usr/bin/cc', CXX='/usr/bin/c++',
               CARGO_ENCODED_RUSTFLAGS='\x1f'.join(f'--remap-path-prefix={p}={alias}' for p, alias in roots))
    args = ['--manifest-path', str(manifest), '--config', 'source.crates-io.replace-with="reviewed-gui"',
            '--config', 'source.reviewed-gui.directory=' + json.dumps(str(registry)),
            '--config', f'patch.crates-io.{key[0]}.path=' + json.dumps(str(changed))]
    subprocess.run(['cargo', 'metadata', '--offline', '--format-version', '1', *args],
                   cwd=source, env=env, stdout=subprocess.DEVNULL, check=True)
    assert relink.lock(lock) == expected
    command = ['cargo', 'build', '--frozen', '--release', '--target', TARGET, '--jobs', '1', *args]
    units = portable_units.build(command, TARGET, editor, cwd=source, env=env)
    assert units == receipt['compilerUnits'][editor] and relink.source_tree(changed) == tree
    plasma, = [unit for unit in units['units'] if unit['package'] == ' v'.join(key)]
    assert plasma['compiledFor'] == [TARGET] and 'client' in plasma['features']
    image = work / editor
    subprocess.run(['strip', '--strip-all', '-o', image, targets / TARGET / 'release' / editor], check=True)
    raw = image.read_bytes()
    assert linux_image(raw, 'linux-x64') and marker in raw and digest(image) != original[editor]
    assert digest(crate / relink.XML) == before and all(digest(base / n) == original[n] for n in NAMES)
    shutil.copyfile(image, targets / 'relinked-editor')
    shutil.copyfile(xml, targets / 'modified.xml')
    print(json.dumps(dict(revision=revision, target=TARGET, archiveSha256=digest(archive),
          compilerSha256=digest(base / 'compiler.json'), originalDesktopSha256=original[editor],
          relinkedDesktopSha256=digest(image), workerSha256=original[worker], replacement=key,
          crateSha256=checksum, lockSha256=digest(lock), replacementSourceTree=tree,
          xml=str(relink.XML), originalXml=before, modifiedXml=after, marker=relink.MARKER,
          markerOffset=raw.index(marker), replacementUnit=plasma, matchedCompilerUnits=len(units['units'])), indent=2))
RELINK
/usr/bin/python3 -IB -m json.tool "$OUT/relink.json" > /dev/null
mkdir "$OUT/modified"
install -m 700 "$scratch/desktop/relinked-editor" "$OUT/modified/immich-folder-watch"
install -m 600 "$scratch/desktop/modified.xml" "$OUT/modified/modified.xml"
(
    cd "$OUT"
    echo '5421c93d3399ffe116ad2da2192cfff47cbb4079604f5e18aa0a6fadb1891298  relink.json' | sha256sum --strict --check
    /usr/bin/python3 -IB - <<'VERIFY'
import hashlib, json
from pathlib import Path
receipt = json.loads(Path('relink.json').read_bytes())
for name, field in [('immich-folder-watch', 'relinkedDesktopSha256'), ('modified.xml', 'modifiedXml')]:
    with (Path('modified') / name).open('rb') as src:
        assert hashlib.file_digest(src, 'sha256').hexdigest() == receipt[field]
print('Retained the verified modified editor and XML')
VERIFY
)
